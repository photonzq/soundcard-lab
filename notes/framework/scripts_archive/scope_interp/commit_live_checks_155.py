"""Commits the live checks' work of plan Section 155.12 on main in two commits through a private index: first the fix
of frontend/checks/meters_live_check.py, then the notes (the plan's Section 155.12 and the archive's index). Each shared
file's blob is built from HEAD's text by this work's own script (edit_meters_live_check_csv.py, plan_155_12.py,
readme_live_checks_155.py); every block the script changed or added must stand word for word in the working file.
Every other path's blob comes from the working file through git's own conversion (hash-object --path), checked against
an ordinary read of the file (line ends converted) and for NUL bytes. Main moves only from the HEAD read at the start;
the shared index then takes the new blobs for these paths alone. The identity is the repository's own (git config).
The same method as commit_case_e_155.py.

Usage: python commit_live_checks_155.py <repository root> <private index path>
"""
import difflib
import os
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]

A = "notes/framework/scripts_archive/scope_interp/"

COMMITS = [
    ([
        "frontend/checks/meters_live_check.py",
        A + "edit_meters_live_check_csv.py",
    ], "Meters live check: the peak's row of the Save CSV table read under the name of the method in force ('true "
       "peak (FS)' while the peaks are read between the samples, the default since plan Section 155.11), and that name "
       "checked; its first live run with the true peaks had failed on the old name (plan Section 155.12)"),
    ([
        "notes/framework/framework_plan.md",
        "notes/framework/scripts_archive/README.md",
    ] + [A + n for n in ("section_155_12.md", "plan_155_12.py", "commit_live_checks_155.py",
                         "readme_live_checks_155.py")],
     "Plan Section 155.12: the live checks of the scope's curve and the meters' true peaks, run on the computer's own "
     "speakers and microphone against the Windows package at 6c52921b. engine_results_check 33, end_to_end_check 41 "
     "and meters_page_render_check 36 pass; meters_live_check passes after its CSV fix, its one L_AFmax miss of "
     "0.0045 dB traced to its own step 3, which restarts the bank; the page-link counts (ten against eleven) and the "
     "preset pattern's need for a second input fail for reasons of their own. No numbered item added"),
]


def git(*args, env=None, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


# Paths whose blob comes from HEAD's text and this work's script, not from the working file.
FROM_HEAD = {
    "frontend/checks/meters_live_check.py": ["edit_meters_live_check_csv.py"],
    "notes/framework/framework_plan.md": ["plan_155_12.py"],
    "notes/framework/scripts_archive/README.md": ["readme_live_checks_155.py"],
}


def built_from_head(path, old):
    """HEAD's text of path with this work's scripts run on it, in a copy beside the private index; refused unless every
    block that the scripts changed or added stands word for word in the working file."""
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "head_" + os.path.basename(path).lstrip("."))
    open(copy, "wb").write(head)
    for script in FROM_HEAD[path]:
        subprocess.run([sys.executable, os.path.join(ROOT, A, script), copy], check=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    base = head.decode("utf-8").replace("\r\n", "\n").split("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    added = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, mine, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "delete":
            sys.exit(f"{path}: the scripts deleted HEAD's lines {i1 + 1} to {i2} without a replacement")
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: a changed block (line {j1 + 1}) is not in the working file as it stands")
        added += j2 - j1
    print(f"{path}: {added} lines changed or inserted in HEAD's text, each block also in the working file")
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
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    for paths, msg in COMMITS:
        old = git("rev-parse", "HEAD").decode().strip()
        git("read-tree", old, env=env)
        blobs = {}
        for p in paths:
            blobs[p] = blob_of(p, env, old)
            git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
        tree = git("write-tree", env=env).decode().strip()
        commit = git("commit-tree", tree, "-p", old, "-m", msg, env=env).decode().strip()
        git("update-ref", "refs/heads/main", commit, old)
        for p, b in blobs.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{b},{p}")
        print(f"main {old[:8]} -> {commit[:8]}: {len(paths)} paths")


if __name__ == "__main__":
    main()
