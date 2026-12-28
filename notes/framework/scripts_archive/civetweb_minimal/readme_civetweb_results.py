"""The rows of the results' scripts, after readme_civetweb_minimal.py's own row, in the index. Refuses unless the anchor
occurs once; keeps CRLF. Argument: this index's path.
"""
import sys

p = sys.argv[1]
t = open(p, encoding="utf-8", newline="").read()
anchor = ("| `civetweb_minimal/readme_civetweb_minimal.py` | This section's heading, its note and these rows. Argument: this "
          "index's path. | Historical |\r\n")
rows = [
    "| `civetweb_minimal/linux_android_run.sh` | On the Linux test computer, each step in folders of its own under the "
    "work folder: `build.sh --run-checks`, the Linux package with `package_check_linux.py` (nothing installed), "
    "`build_android.sh --checks`, then `binary_scan.py` on every gateway and recorder program and library. Argument: the "
    "work folder, which holds the commit's export in `tree/` and `binary_scan.py`. | Reusable |",
    "| `civetweb_minimal/android_rerun.sh` | The Android step again with a home folder whose `soundcard-deps` links to the "
    "Android work's (`~/scm-work/android-port/app-home`), since the real home folder holds no HDF5 for Android; then the "
    "scan of the Android programs and libraries. Argument: the work folder. | Reusable |",
    "| `civetweb_minimal/section168_results.py` | Plan Section 168.6 rewritten with the results of the builds and scans "
    "of 0ce5a954, in the plan and in `section168.md` alike. Argument: the plan's path. | Historical |",
    "| `civetweb_minimal/readme_civetweb_results.py` | These rows. Argument: this index's path. | Historical |",
    "| `civetweb_minimal/commit_civetweb_results.py` | Commits 168.6, `section168.md`, these scripts and rows as "
    "`commit_civetweb_minimal.py` commits, from the files as Python reads them. Arguments: the repository root, the "
    "message's file, the repository's name and e-mail. | Historical |",
]
if t.count(anchor) != 1:
    sys.exit(f"refused: the anchor found {t.count(anchor)} times")
t = t.replace(anchor, anchor + "\r\n".join(rows) + "\r\n")
with open(p, "w", encoding="utf-8", newline="") as f:
    f.write(t)
print("rows added")
