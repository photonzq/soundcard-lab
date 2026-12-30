"""The share of a release archive that each part takes (framework_plan.md, Section 43.5, as Table 83 of Section 43.1
gave it): for a package's zip, the size unpacked and the compressed size of the entries of the programs (bin/), the
pages' scripts (web/*.js), the rest of the pages (web/), and everything else, with each part's share of the
entries' compressed size. Reads only the archive.

    python web_release_share.py <package .zip>
"""
import sys
import zipfile


def part(name):
    inner = name.split("/", 1)[-1]  # the path below the package's own folder
    if inner.startswith("web/") and inner.endswith(".js") and inner.count("/") == 1:
        return "web/*.js"
    if inner.startswith("web/"):
        return "web/ (the rest)"
    if inner.startswith("bin/"):
        return "bin/"
    return "the rest"


def main():
    z = zipfile.ZipFile(sys.argv[1])
    parts, total_c, total_u = {}, 0, 0
    for info in z.infolist():
        c, u = parts.get(part(info.filename), (0, 0))
        parts[part(info.filename)] = (c + info.compress_size, u + info.file_size)
        total_c += info.compress_size
        total_u += info.file_size
    for name, (c, u) in sorted(parts.items()):
        print(f"{name}: unpacked {u / 1024:.1f} KiB, in the zip {c / 1024:.1f} KiB, {100 * c / total_c:.1f} % of the "
              f"entries")
    print(f"all: unpacked {total_u / 1024:.1f} KiB, entries {total_c / 1024:.1f} KiB")


if __name__ == "__main__":
    main()
