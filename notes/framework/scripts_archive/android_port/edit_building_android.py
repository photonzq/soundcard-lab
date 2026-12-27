"""Adds the section "A build for Android phones" to BUILDING.md, before "A build with LLVM", from
building_android_section.md beside this script (framework_plan.md, Section 159.43, the user's request): the build
computer's setup once (the distribution's tools, the SDK's command-line tools and packages, the debug key), the two
build steps, installing the APK and running from adb's shell, and the limits that the audit found. Writes nothing
unless the anchor occurs once and the section is absent; keeps the file's line endings. Argument: the repository root.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1])
ANCHOR = "\n## A build with LLVM\n"


def main():
    path = ROOT / "BUILDING.md"
    raw = path.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if t.count(ANCHOR) != 1:
        sys.exit(f"BUILDING.md: the anchor occurs {t.count(ANCHOR)} times: nothing written")
    if "\n## A build for Android phones\n" in t:
        sys.exit("BUILDING.md: the section is there already: nothing written")
    section = (HERE / "building_android_section.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    t = t.replace(ANCHOR, "\n" + section + "\n" + ANCHOR)
    path.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print(f"BUILDING.md: the section added ({section.count(chr(10)) + 1} lines)")


if __name__ == "__main__":
    main()
