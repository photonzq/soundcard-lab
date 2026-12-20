"""Commit plan Section 108 on main through a temporary index: the plan and scripts_archive/README.md as the committed
versions with notes_refinement_design.py's changes alone (other sessions' uncommitted edits in the working files stay
out of the commit and in the files), the seven figures and the numbers' output and this folder's scripts as their bytes
(text with LF line endings); every committed blob read back and compared; the shared index's entries for these paths
reset to the new HEAD; update-ref refuses if main moved meanwhile.

Run:  python commit_section108.py <message file>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import notes_refinement_design as nd  # noqa: E402

ROOT = HERE.parents[3]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
TEXT = [
    "notes/framework/research_records/auto_refinement/refinement_numbers.txt",
    "notes/framework/scripts_archive/auto_refinement/refinement_numbers.py",
    "notes/framework/scripts_archive/auto_refinement/fig_refinement.py",
    "notes/framework/scripts_archive/auto_refinement/section108.md",
    "notes/framework/scripts_archive/auto_refinement/notes_refinement_design.py",
    "notes/framework/scripts_archive/auto_refinement/commit_section108.py",
    "notes/framework/scripts_archive/modulation/reflow_section100.py",
]
BINARY = [f"notes/framework/figures/framework_refine_{n}.png" for n in
          ("resonance", "notch", "rule", "sweeps", "fra_passes", "fra_online", "fra_runs")]


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "-C", str(ROOT), *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    old = git("rev-parse", "refs/heads/main").decode().strip()
    meant = {
        PLAN: nd.apply_plan(git("show", f"{old}:{PLAN}").decode("utf-8"), nd.SECTION.read_text(encoding="utf-8"))
        .encode("utf-8"),
        README: nd.apply_readme(git("show", f"{old}:{README}").decode("utf-8")).encode("utf-8"),
    }
    for p in TEXT:
        meant[p] = (ROOT / p).read_bytes().replace(b"\r\n", b"\n")
    for p in BINARY:
        meant[p] = (ROOT / p).read_bytes()
    fd, idx = tempfile.mkstemp(prefix="idx_section108_")
    os.close(fd)
    os.unlink(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    try:
        git("read-tree", old, env=env)
        for p, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            git("update-index", "--add", "--cacheinfo", f"100644,{sha},{p}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(idx):
            os.unlink(idx)
    new = git("commit-tree", tree, "-p", old, data=msg.encode("utf-8")).decode().strip()
    git("update-ref", "refs/heads/main", new, old)
    bad = sum(git("cat-file", "blob", f"{new}:{p}") != data for p, data in meant.items())
    git("reset", "-q", "--", *meant.keys())
    print("commit", new[:8], "on", old[:8], "-", len(meant), "paths,", bad, "mismatches")
    print(git("log", "-1", "--format=%an <%ae> / %cn <%ce>", new).decode().strip())


if __name__ == "__main__":
    main()
