"""Commits plan Section 97's work on main in two commits, code and notes, through a private index, so that the shared
index and the other sessions' changes in the working tree stay as they are: each blob from the working file through
git's own conversion (hash-object --path), checked against an ordinary read of the file (line ends converted) and for
NUL bytes; the index is HEAD's plus these paths; main moves only from the HEAD read at the start; the shared index then
takes the new blobs for these paths alone. The identity is the repository's own (git config). The plan and the
archive's index, in which another session's section stood in the working tree beside this one, are built instead
from HEAD's text by this work's own scripts (plan_97_design.py and plan_97_decisions.py; readme_cal_files.py), the section they add
checked to stand word for word in the working file.

Usage: python commit_cal_files.py <repository root> <private index path>
"""
import os
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]

CODE = [
    "gateway/src/calibration.h",
    "gateway/src/calibration.cpp",
    "gateway/src/impedance.h",
    "gateway/src/impedance.cpp",
    "gateway/src/files.cpp",
    "gateway/checks/files_check.cpp",
    "frontend/web/files.html",
    "frontend/web/files.js",
    "frontend/web/files.css",
    "frontend/checks/files_page_check.js",
]
A = "notes/framework/scripts_archive/cal_files/"
NOTES = [
    "notes/framework/framework_plan.md",
    "notes/framework/interfaces.md",
    "notes/framework/calibration_file_format.md",
    "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/fig_cal_files.py",
    "notes/framework/figures/framework_calfiles_upload.png",
    "notes/framework/figures/framework_calfiles_state.png",
    "notes/framework/figures/framework_calfiles_route.png",
    "notes/framework/figures/framework_calfiles_page.png",
    "notes/framework/scripts_archive/cal_average/commit_cal_average.py",
] + [A + n for n in (
    "plan_97_design.py", "plan_97_decisions.py", "edit_gateway_listing.py", "edit_files_upload.py",
    "fix_files_long_lines.py", "edit_files_page.py", "fix_files_js_line.py", "edit_files_css_check.py",
    "edit_files_check.py", "fix_files_check_list.py", "edit_docs.py", "cal_files_build.cmd", "cal_files_shots.py",
    "commit_cal_files.py", "readme_cal_files.py")]

MSG_CODE = ("Files page: the Calibration page's files and the Impedance page's fixture calibration sets in two tables "
            "(GET /api/calibrations: note, time, size, the calibration in force), each with a JSON download from its "
            "page's own route and Delete through its page's own request; the upload places a calibration file or a "
            "set into its folder when its page could read it; files_check 491, files_page_check 80")
MSG_NOTES = ("Plan Section 97: the calibration files on the Files page (the designs, the user's decisions: both kinds "
             "in two tables, Download, Delete and Upload, a listing route; as built, with the checks; Figures 247 to "
             "250); interfaces.md Section 8.2; calibration_file_format.md (upload through the Files page); archive "
             "rows for cal_files/ and fig_cal_files.py")


def git(*args, env=None, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


# Paths whose blob comes from HEAD's text and this work's scripts, not from the working file.
FROM_HEAD = {
    "notes/framework/framework_plan.md": ["plan_97_design.py", "plan_97_decisions.py"],
    "notes/framework/scripts_archive/README.md": ["readme_cal_files.py"],
}


def built_from_head(path, old):
    """HEAD's text of path with this work's scripts run on it, in a copy beside the private index; refused unless the
    part they add stands word for word in the working file."""
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "head_" + os.path.basename(path))
    open(copy, "wb").write(head)
    for script in FROM_HEAD[path]:
        subprocess.run([sys.executable, os.path.join(ROOT, A, script), copy], check=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n")
    base = head.decode("utf-8").replace("\r\n", "\n").rstrip("\n")
    if not mine.startswith(base):
        sys.exit(f"{path}: the scripts changed HEAD's text, not only added to it")
    added = mine[len(base):].strip("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    if added not in work:
        sys.exit(f"{path}: the part added is not in the working file as it stands")
    print(f"{path}: {len(added)} characters added to HEAD's text, the same in the working file")
    return copy


def blob_of(path, env, old):
    src = built_from_head(path, old) if path in FROM_HEAD else os.path.join(ROOT, path)
    raw = open(src, "rb").read()
    blob = git("hash-object", "-w", "--path", path, src, env=env).decode().strip()
    stored = git("cat-file", "-p", blob, env=env)
    if stored not in (raw, raw.replace(b"\r\n", b"\n")):
        sys.exit(f"{path}: the blob differs from the file as read ({len(stored)} against {len(raw)} bytes)")
    if not path.endswith(".png") and b"\0" in stored:
        sys.exit(f"{path}: NUL bytes in the blob")
    return blob


def main():
    old = git("rev-parse", "HEAD").decode().strip()
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    git("read-tree", old, env=env)
    blobs = {}
    commit = old
    for paths, msg in ((CODE, MSG_CODE), (NOTES, MSG_NOTES)):
        for p in paths:
            blobs[p] = blob_of(p, env, old)
            git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
        tree = git("write-tree", env=env).decode().strip()
        commit = git("commit-tree", tree, "-p", commit, "-m", msg, env=env).decode().strip()
        print(f"commit {commit[:8]}: {len(paths)} paths")
    git("update-ref", "refs/heads/main", commit, old)
    for p, b in blobs.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{b},{p}")
    print(f"main {old[:8]} -> {commit[:8]}")


if __name__ == "__main__":
    main()
