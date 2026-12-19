"""Commits plan Section 95's work on main in two commits, code and notes, through a private index, so that the shared
index and the other sessions' changes in the working tree stay as they are: each blob from the working file through
git's own conversion (hash-object --path), checked against an ordinary read of the file (line ends converted) and for
NUL bytes; the index is HEAD's plus these paths; main moves only from the HEAD read at the start; the shared index then
takes the new blobs for these paths alone. The identity is the repository's own (git config). The plan and the
archive's index, in which another session's section stood in the working tree beside this one, are built instead
from HEAD's text by this work's own scripts (plan_95_design.py and plan_95_decisions.py; readme_cal_average.py), the section they add
checked to stand word for word in the working file.

Usage: python commit_cal_average.py <repository root> <private index path>
"""
import os
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]

CODE = [
    "gateway/src/calibration.cpp",
    "gateway/checks/calibration_check.cpp",
    "frontend/web/calibration.js",
    "frontend/web/calibration.html",
    "frontend/checks/calibration_page_check.js",
]
A = "notes/framework/scripts_archive/cal_average/"
NOTES = [
    "notes/framework/framework_plan.md",
    "notes/framework/interfaces.md",
    "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/fig_cal_average.py",
    "notes/framework/figures/framework_read_after.png",
    "notes/framework/figures/framework_read_fresh.png",
    "notes/framework/figures/framework_read_ring.png",
    "notes/framework/figures/framework_dmm_vpp.png",
    "notes/framework/figures/framework_cal_average_page.png",
] + [A + n for n in (
    "plan_95_design.py", "plan_95_decisions.py", "fix_averages_comment.py", "edit_calibration_js.py",
    "edit_calibration_html.py", "edit_page_check.py", "edit_gateway_check.py", "fix_long_lines.py",
    "edit_interfaces.py", "cal_average_build.cmd", "cal_average_shots.py", "readme_cal_average.py",
    "commit_cal_average.py")]

MSG_CODE = ("Calibration page: Read averages the newest N seconds (Averages (s) under Input reading, 1 to 10, kept in "
            "the browser; the gateway's read takes averages, reads each 1 s block taken at once from the engine's "
            "ring and keeps the amplitude mean of their rms, reading.averages in the state; the ring's room checked), "
            "and the DMM's value in V rms or V pp (Amplitude (V pp) in both tables, each field filling the other, "
            "Set K taking the one typed last, converted exactly); calibration_check 480, calibration_page_check 277")
MSG_NOTES = ("Plan Section 95: the input's reading averaged over several seconds and the DMM's value as peak to peak "
             "(the designs, Eqs. 356 to 359, Figures 239 to 243, the user's decisions: the newest N seconds from the "
             "ring, the amplitude mean, at most 10 s; as built, with the checks); interfaces.md Sections 22.4 and "
             "22.5; archive rows for cal_average/ and fig_cal_average.py")


def git(*args, env=None, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


# Paths whose blob comes from HEAD's text and this work's scripts, not from the working file.
FROM_HEAD = {
    "notes/framework/framework_plan.md": ["plan_95_design.py", "plan_95_decisions.py"],
    "notes/framework/scripts_archive/README.md": ["readme_cal_average.py"],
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
