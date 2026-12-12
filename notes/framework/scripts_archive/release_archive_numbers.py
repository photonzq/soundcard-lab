"""The package archive by part, and what xz would make of it (framework_plan.md, the section on optimising the release
package, Table 83 and item 3 of its list). Reads a package zip (packaging/build_package_windows.cmd writes it), sums
each part's unpacked and compressed sizes (bin/, the pages' scripts, the rest of web/, the top-level files, the
licences), then repacks every file into a tar in memory and compresses it with gzip at level 9 and with xz at its
highest level (preset 9, extreme), against the zip file's own size.

    python release_archive_numbers.py <package .zip>"""
import collections
import gzip
import io
import lzma
import os
import sys
import tarfile
import zipfile

path = sys.argv[1]
z = zipfile.ZipFile(path)
packed, unpacked = collections.Counter(), collections.Counter()
for i in z.infolist():
    parts = i.filename.split("/")
    key = parts[1] if len(parts) > 2 else "(top)"
    if key == "web" and parts[2].endswith(".js"):
        key = "web/*.js"
    packed[key] += i.compress_size
    unpacked[key] += i.file_size
total = sum(packed.values())
for k in sorted(packed, key=lambda k: -packed[k]):
    print(f"{k:10s} {unpacked[k] / 1024:8.1f} KiB unpacked {packed[k] / 1024:8.1f} KiB in the zip "
          f"({100 * packed[k] / total:.1f} %)")
print(f"all        {sum(unpacked.values()) / 1024:8.1f} KiB unpacked {total / 1024:8.1f} KiB in the zip")
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w") as t:
    for i in z.infolist():
        if i.is_dir():
            continue
        data = z.read(i)
        ti = tarfile.TarInfo(i.filename)
        ti.size = len(data)
        t.addfile(ti, io.BytesIO(data))
raw = buf.getvalue()
zs = os.path.getsize(path)
xz = len(lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME))
gz = len(gzip.compress(raw, 9))
print(f"zip file {zs} bytes; the same files as a tar {len(raw)}, tar.gz (9) {gz}, tar.xz (9e) {xz}: "
      f"xz / zip = {xz / zs:.3f}")
