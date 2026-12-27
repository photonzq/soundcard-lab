"""The rows of plan Section 159.49 (the merge as made) in the archive's index, after the row of merge_prepare.py,
refusing unless that row occurs once and these rows are absent. Line ends are kept as the index has them.

    python readme_159_49.py <path of scripts_archive/README.md>
"""
import os
import sys

README = sys.argv[1]
AFTER = "| `android_port/merge_prepare.py` |"
ROWS = [
    "| `android_port/section159_49.md` | Plan Section 159.49 as committed: the merge of android-port into main as made "
    "(the commits, the three builds with their checks, the scan of the APK's libraries, and both branches moved to the "
    "commit that holds this section). | Plan |",
    "| `android_port/insert_159_49.py` | Inserts `section159_49.md` at the end of Section 159, before Section 160, "
    "refusing unless Section 160's heading occurs once, 159.48 stands before it and 159.49 is absent. Argument: the "
    "plan's path. | Historical |",
    "| `android_port/readme_159_49.py` | These rows, after the row of `merge_prepare.py`. Argument: this index's path. "
    "| Historical |",
    "| `android_port/merge_build_run.sh` | On the Linux test computer, from an export of the prepared merge (LF line "
    "ends) in `~/scm-work/merge/src`: `build.sh --run-checks`, then `build_android.sh --checks` and "
    "`android/build_apk.sh --debuggable`, each in a scratch HOME of its own (the Linux build with the computer's "
    "static libraries through SOUNDCARD_DEPS, the Android build with a copy of an HDF5 for the phone and the SDK "
    "through ANDROID_HOME), one status line per step. Argument: the install-android folder to copy. | Reusable |",
    "| `android_port/merge_windows_check.ps1` | On Windows, from an export of the prepared merge: `build.ps1 -Asio on "
    "-RunChecks` in build folders of its own (LOCALAPPDATA pointed at `%USERPROFILE%\\scm-merge-build`), git describe "
    "through a private index, below-normal priority; the export removed afterwards. Arguments: -Repo, -Commit, -Log. "
    "| Reusable |",
    "| `android_port/merge_move_main.py` | Moves the shared Drive checkout's main forward to a commit already in the "
    "repository, by the method of `auto_refinement/merge_into_main.py`: each changed path written beside its name and "
    "renamed onto it in the working file's own line endings, a file someone edited since main merged three ways (a "
    "conflict stops everything before anything is written), update-ref guarded by the old value, the index of those "
    "paths reset and its trailer checked, every path read back; `--dry-run` prints the plan only. Arguments: the "
    "checkout, the new commit, main's commit now. | Reusable |",
    "| `android_port/commit_on.py` | Makes a commit on top of a given commit without moving any branch or touching any "
    "checkout, through a private index: new files from the working tree, named files as the base's text with one's "
    "own script run on them; the new tree must differ from the base's in those paths alone. Arguments: the "
    "repository's root, a scratch folder, the base commit, a message file, then `new:<path>` or "
    "`built:<path>=<script>`. | Reusable |",
]

with open(README, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
if any(line.startswith("| `android_port/section159_49.md` |") for line in lines):
    sys.exit("the index holds these rows already")
at = [i for i, line in enumerate(lines) if line.startswith(AFTER)]
if len(at) != 1:
    sys.exit(f"the row of merge_prepare.py occurs {len(at)} times, not once")
lines[at[0] + 1:at[0] + 1] = ROWS
text = "\n".join(lines)
out = text.replace("\n", "\r\n") if crlf else text
tmp = README + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, README)
print(f"{len(ROWS)} rows inserted after the row of merge_prepare.py ({'CRLF' if crlf else 'LF'})")
