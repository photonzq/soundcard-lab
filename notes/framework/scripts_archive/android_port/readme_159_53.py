"""The rows of plan Section 159.53 (the release APK as built) in the archive's index, after the row of readme_159_52.py,
refusing unless that row occurs once and these rows are absent. Line ends are kept as the index has them.

    python readme_159_52.py <path of scripts_archive/README.md>
"""
import os
import sys

README = sys.argv[1]
AFTER = "| `android_port/readme_159_52.py` |"
ROWS = [
    '| `android_port/section159_53.md` | Plan Section 159.53 as committed: the release APK as the user chose it (--release strips with --strip-all, trial builds with --strip-debug, the libraries as built kept beside the APK, the version code from the commit count for every build, the same debug key and application id, never a key made on the spot), with the checks on the Linux test computer. | Plan |',
    "| `android_port/edit_release_apk.py` | The edits of Section 159.53 in `android/build_apk.sh` (`--release`, `--version-code`, the stripping and the symbols folder, the key guard, the summary line) and BUILDING.md's Android section (the release command, the paragraph on `build_apk.sh`, version-code downgrades at the install step, the limit dropped). Exact replacements, each found once; a second run changes nothing. Argument: the repository's root, or the path of a copy of either file. | Historical |",
    "| `android_port/release_apk_check.sh` | On the Linux test computer, from an export of the tree in a scratch HOME with a copy of an HDF5 for the phone: a trial build with --build, --release refused without git or --version-code, a release with --version-code, --release with --debuggable refused, and a trial build in a repository made of the export; each APK read back for its size, debug flag, version code and the libraries' symbol and debug sections. Argument: the install-android folder to copy. | Reusable |",
    "| `android_port/insert_159_53.py` | Inserts `section159_53.md` at the end of Section 159, before Section 160, refusing unless 159.52 stands before it and 159.53 is absent. Argument: the plan's path. | Historical |",
    "| `android_port/readme_159_53.py` | These rows, after the row of `readme_159_52.py`. Argument: this index's path. | Historical |",
]

with open(README, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
if any(line.startswith("| `android_port/section159_53.md` |") for line in lines):
    sys.exit("the index holds these rows already")
at = [i for i, line in enumerate(lines) if line.startswith(AFTER)]
if len(at) != 1:
    sys.exit(f"the row of readme_159_52.py occurs {len(at)} times, not once")
lines[at[0] + 1:at[0] + 1] = ROWS
text = "\n".join(lines)
out = text.replace("\n", "\r\n") if crlf else text
tmp = README + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, README)
print(f"{len(ROWS)} rows inserted after the row of readme_159_52.py ({'CRLF' if crlf else 'LF'})")
