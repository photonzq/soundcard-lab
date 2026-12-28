"""The dB conversion as built (the user's choice L1; performance_review.md, "The dB conversion timed"): its code, its
check in dsp_checks.cpp, the licence's paragraph on fdlibm, the review's text and this folder's scripts, committed
through ../dsp_comments/commit_paths.py (a private index read from HEAD, LF line ends, no NUL byte, main moved only if
it is still at that HEAD), the archive index as insertions alone. Refused where HEAD changed any of the edited files
since BASE, main when the edits began, so that no other session's change is undone.

usage: python -I commit_db_levels.py ROOT MESSAGE_FILE NAME EMAIL
"""
import os
import subprocess
import sys

BASE = "fd538873"  # main when the edits began (the timing's commit)
EDITED = ["engine/CMakeLists.txt", "engine/src/live.cpp", "engine/diagnostics/dsp_checks.cpp", "gateway/CMakeLists.txt",
          "gateway/src/processing.cpp", "gateway/src/processing.h", "licenses/README.txt",
          "notes/framework/performance_review.md", "notes/framework/scripts_archive/vector_log/logbench.cpp"]
NEW = ["engine/src/db_levels.h", "engine/src/db_levels.cpp", "engine/src/db_levels_log.cpp",
       "notes/framework/scripts_archive/vector_log/export_working.py",
       "notes/framework/scripts_archive/vector_log/linux_db_checks.sh",
       "notes/framework/scripts_archive/vector_log/review_db_levels.py",
       "notes/framework/scripts_archive/vector_log/commit_db_levels.py"]
INSERT_ONLY = ["notes/framework/scripts_archive/README.md"]


def main():
    root, message_file, name, email = sys.argv[1:5]
    r = subprocess.run(["git", "--no-optional-locks", "diff", "--name-only", BASE, "HEAD", "--", *EDITED, *INSERT_ONLY],
                       cwd=root, capture_output=True, text=True)
    if r.returncode != 0 or r.stdout.strip():
        sys.exit(f"refused: HEAD changed since {BASE}: {r.stdout.split() or r.stderr}")
    tool = os.path.join(root, "notes", "framework", "scripts_archive", "dsp_comments", "commit_paths.py")
    r = subprocess.run([sys.executable, tool, root, message_file, name, email, "--insert-only", *INSERT_ONLY, "--",
                        *EDITED, *NEW], capture_output=True, text=True)
    print(r.stdout, r.stderr)
    sys.exit(r.returncode)


main()
