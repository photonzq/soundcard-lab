"""The package and its launcher named soundcardlab (the user's choice): the launcher soundcardlab(.exe), the archives
soundcardlab-<version>-<system>, the program's licence file soundcardlab-LICENSE.txt, the CMake project and the
package's README and VERSION; plan Section 38 and the root README follow. The data and status folders the programs
use (soundcard-recordings, soundcard-recorder, soundcard-engine) and the build folders keep their names, so that users'
data stays where it is.

Argument: the repository root.
"""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
KEEP = r"(?!-(?:recordings|recorder|engine|deps|package-build|gateway|lab)\b)"
WORD = re.compile(r"(?<![\w/.-])soundcard(?![\w])" + KEEP)

files = ["CMakeLists.txt", "launcher/CMakeLists.txt", "launcher/launcher.cpp", "packaging/VERSION.in",
         "packaging/README-windows.txt", "packaging/README-linux.txt", "packaging/build_package_windows.cmd",
         "packaging/build_package_linux.sh", "packaging/package_check_windows.py", "packaging/package_check_linux.py",
         "licenses/README.txt", "README.md", "notes/framework/scripts_archive/packaging/close_during_tone_check.py"]
for rel in files:
    p = root / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    new, n = WORD.subn("soundcardlab", s)
    if rel == "packaging/README-windows.txt":
        new = new.replace("Sound-card measurement program for Windows",
                          "soundcardlab: a sound-card measurement program for Windows", 1)
    if rel == "packaging/README-linux.txt":
        new = new.replace("Sound-card measurement program for Linux",
                          "soundcardlab: a sound-card measurement program for Linux", 1)
    if rel == "launcher/launcher.cpp":
        new = new.replace('"Starts the sound-card measurement program: the engine', '"Starts soundcardlab, the sound-card '
                          'measurement program: the engine', 1)
    p.write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    print(f"{rel}: {n} names")

# plan Section 38
p = root / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")
start = s.index("## 38. A package to redistribute")
end = s.index("## References", start)
sec = s[start:end]
sec, n = WORD.subn("soundcardlab", sec)
old_item = """5. **The names.** The launcher and the archives are called `soundcardlab`; the product's name is the user's to choose,
   and a few lines of the root `CMakeLists.txt` and `launcher/CMakeLists.txt` change it."""
new_item = """5. **The name.** The user named the program soundcardlab: the launcher, the archives and the licence file carry it.
   The folders the programs keep their data and status in (`soundcard-recordings`, `soundcard-recorder`,
   `soundcard-engine`) keep their names, so that users' data stays where it is."""
if old_item not in sec:
    sys.exit("plan item 5 not found")
sec = sec.replace(old_item, new_item)
p.write_text(s[:start] + sec + s[end:], encoding="utf-8", newline="")
print(f"framework_plan.md Section 38: {n} names")
