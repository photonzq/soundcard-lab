"""The background subtraction as built (plan Section 172.6) committed on main: its code, its checks and its notes,
through ../dsp_comments/commit_paths.py (a private index read from HEAD, LF line ends, no NUL byte, main moved only if
it is still at that HEAD). The edited code files are taken only if HEAD's text of each is still the one the edits were
made on (BASE, main when the build began), so that no other session's change is undone; the notes (the plan,
interfaces.md, the frontend README and the archive index) go in as insertions alone, which commit_paths.py checks.
Afterwards the plan's numbering is checked on the new HEAD (unchanged: Eq. 569, Table 398, Figure 496).

usage: python -I commit_s172_6.py ROOT MESSAGE_FILE NAME EMAIL
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "520d16a35533cb43de23024a80ee6c656c0d8e3b"  # main when the build began (Section 172.5's commit)
CODE = ["frontend/web/app.js", "frontend/web/header.js", "frontend/web/index.html", "frontend/web/style.css",
        "frontend/checks/page_logic_check.js"]
NEW = ["frontend/web/bgsub.js", "frontend/checks/bgsub_check.js", "frontend/checks/bg_subtract_check.py",
       "notes/framework/scripts_archive/bg_subtract/notes_172_6.py",
       "notes/framework/scripts_archive/bg_subtract/bench_subtract_codes.js",
       "notes/framework/scripts_archive/bg_subtract/commit_s172_6.py"]
NOTES = ["notes/framework/framework_plan.md", "notes/framework/interfaces.md", "frontend/README.md",
         "notes/framework/scripts_archive/README.md"]


def git(root, *args):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout.decode("utf-8", errors="replace")


def main():
    root, message_file, name, email = sys.argv[1:5]
    changed = git(root, "diff", "--name-only", BASE, "HEAD", "--", *CODE).split()
    if changed:
        sys.exit(f"refused: HEAD changed {changed} since the edits were made on {BASE[:8]}")
    tool = os.path.join(root, "notes", "framework", "scripts_archive", "dsp_comments", "commit_paths.py")
    r = subprocess.run([sys.executable, tool, root, message_file, name, email, "--insert-only", *NOTES, "--", *CODE,
                        *NEW], capture_output=True)
    print(r.stdout.decode("utf-8", errors="replace"), r.stderr.decode("utf-8", errors="replace"))
    if r.returncode != 0:
        sys.exit("commit_paths.py refused; nothing committed")
    check = os.path.join(root, "notes", "framework", "scripts_archive", "figure_alt_text", "plan_numbers_check.py")
    r = subprocess.run([sys.executable, "-X", "utf8", check, root, "HEAD", "172"], capture_output=True,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    print(r.stdout.decode("utf-8", errors="replace"))


main()
